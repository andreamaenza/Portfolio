library(data.table)
library(factorMerger)
library(dplyr)
library(lmtest)
library(sandwich)
options(scipen=999)
vet<-c('1011','1112','1213','1314','1415','1516','1617','1718', '1819','1920')
mydata<-as.data.frame(NULL)
for (i in vet){
  prima<-fread(paste("https://www.football-data.co.uk/mmz4281/",i,"/I1.csv",sep=""))
  prima$HomeTeam<-paste(prima$HomeTeam,i,sep="")
  prima$AwayTeam<-paste(prima$AwayTeam,i,sep="")
  mydata <- rbind(mydata,cbind(prima$HomeTeam,prima$AwayTeam,prima$FTHG,prima$FTAG, prima$B365H, prima$B365D, prima$B365A, prima$FTR))
}
#nuovo <- read_excel("C:/Users/Andrea/OneDrive/Desktop/DATA_ManagementVisualization/Visualizzazione_PCA/quotazioni.xlsx")
#nuovo$Data<-ifelse(as.integer(substring(nuovo$Data,7,10))<1000,paste(substring(nuovo$Data,1,6),20,substring(nuovo$Data,7,10),sep=""),nuovo$Data)
#nuovo$Data<-as.POSIXct(nuovo$Data,format = "%d/%m/%Y")
#nuovo<-nuovo[order(as.Date(nuovo$Data,format = "%d/%m/%Y")),]
#nuovo<-nuovo[-nrow(nuovo),]
nuovo<-mydata
#ap<-nuovo
#nuovo<-ap[c(1:(nrow(ap)-209)),]
#nuovo<-ap[c((nrow(ap)-208):nrow(ap)),]

colnames(nuovo)<-c('HomeTeam','AwayTeam','FTHG','FTAG','B365CH','B365CD','B365CA','FTR')
nuovo$B365CH<-as.numeric(nuovo$B365CH)
nuovo$B365CD<-as.numeric(nuovo$B365CD)
nuovo$B365CA<-as.numeric(nuovo$B365CA)
nuovo$finale<-ifelse(nuovo$FTR=='D','X','12')
nuovo$denominatore<-(1/nuovo$B365CH+1/nuovo$B365CD+1/nuovo$B365CA)
nuovo$percentualeH<-(1/nuovo$B365CH)/nuovo$denominatore
nuovo$percentualeD<-(1/nuovo$B365CD)/nuovo$denominatore
nuovo$percentualeA<-(1/nuovo$B365CA)/nuovo$denominatore
nuovo$differenzapercentuale1<-abs(nuovo$percentualeD-nuovo$percentualeA)

z.prop = function(x1,x2,n1,n2){
numeratore = (x1/n1) - (x2/n2)
p.comune = (x1+x2) / (n1+n2)
denominatore = sqrt(p.comune * (1-p.comune) * (1/n1 + 1/n2))
z.prop.ris = numeratore / denominatore
return(pvalue2sided=2*pnorm(-abs(z.prop.ris)))
}

vet<-as.vector(NULL)
for (i in seq(from = 0.01, to = 1, by = 0.001)){
  appo<-nuovo[which(nuovo$differenzapercentuale1<i),]
  # appo<-nuovo[which(abs(nuovo$percentualeH-nuovo$percentualeA)<0.011 |abs(nuovo$percentualeD-nuovo$percentualeA)<0.037),]
  # 
  # inizio<-1
  # fine<-380
  # for (i in 0:9){
  #   estra<-nuovo[c(inizio:fine),]
  #   tappo<-estra[which(abs(estra$percentualeH-estra$percentualeA)<0.011 |abs(estra$percentualeD-estra$percentualeA)<0.037),]
  #   titti<-table(tappo$finale)/nrow(tappo)
  #   numero<-titti[[2]]
  #   medi<-mean(tappo$percentualeD)
  #   print(paste(paste(2010+i,2011+i,sep="-"),numero,medi))
  #   #print(medi)
  #   inizio<-inizio+380
  #   fine<-fine+380
  # }
  
  media<-mean(appo$percentualeD)
  t<-table(appo$finale)/nrow(appo)
  t1<-table(appo$finale)
  numero<-t[[2]]
  differenza<-numero-media
  prova<-z.prop(sum(appo$percentualeD), t1[[2]], nrow(appo), nrow(appo))
  prova2<-prop.test(x = c(sum(appo$percentualeD), t1[[2]]), n = c(nrow(appo), nrow(appo)))
  budget<-1
  #appo$importo<-round(budget*appo$percentualeD)
  #appo$guadperdita<-ifelse(appo$FTR=="D", appo$B365CD*appo$importo-appo$importo,-appo$importo)
  
  appo$guadperdita<-ifelse(appo$FTR=="D", appo$B365CD*budget-budget,-budget)
  appo$cumulativo <- cumsum(appo$guadperdita)
  appo$controllo<-ifelse(appo$cumulativo<0,0,1)
  vet<-rbind(vet,cbind(i,numero,media,differenza,prova,prova2$p.value,nrow(appo)))
  }

vet<-as.data.frame(vet)
names(vet)[5]<-"p-value normale"
names(vet)[6]<-"p-value non param"
names(vet)[7]<-"numerosit�"

plot(vet$i,vet$differenza, type='l')
abline(h=0,col='Red')


plot(appo$cumulativo, type='l')
abline(h=0,col='Red')



library(datarium)
data("marketing", package = "datarium")
head(marketing, 4)
marketing$stdyoutube<-(marketing$youtube-mean(marketing$youtube))/sqrt(var(marketing$youtube))
marketing$stdfacebook<-(marketing$facebook-mean(marketing$facebook))/sqrt(var(marketing$facebook))
marketing$stdsales<-(marketing$sales-mean(marketing$sales))/sqrt(var(marketing$sales))


model <- lm(stdsales ~ stdyoutube + stdfacebook, data = marketing)
mat<-as.matrix(marketing[,c(5:6)])
varianza_residua<-t(as.matrix(model$residuals))%*%as.matrix(model$residuals)/197
varianza_coefficienti<-solve(t(mat)%*%mat)*varianza_residua[1,1]
sqrt(5.155775e-04)
sqrt(varianza_residua[1,1]*0.0050402665)
varianza_residua[1,1]/199*solve(var(mat))

varianza_residua[1,1]/  (var(mat[,1])*199)^(-1)

library(labstatR)

sqrt(diag(vcov(model)))
?vcov

summary(model)
anova(model)


cor(marketing$stdsales,marketing$stdyoutube)
cor(marketing$stdsales,marketing$stdfacebook)
?cor

vet2<-as.vector(NULL)
for (i in seq(from = 0.01, to = 1, by = 0.01)){
  appo2<-nuovo[which(nuovo$differenzapercentuale1>i),]
  appo2$probfav<-ifelse(appo2$percentualeH>=appo2$percentualeA,appo2$percentualeH,appo2$percentualeA)
  appo2$fav<-ifelse(appo2$percentualeH>=appo2$percentualeA,"H","A")
  media2<-mean(appo2$probfav)
  numero2<-nrow(appo2[which(appo2$FTR==appo2$fav),])/nrow(appo2)
  differenza2<-numero2-media2
  #prova<-z.prop(sum(appo2$probfav), nrow(appo2[which(appo2$FTR==appo2$fav),]), nrow(appo2), nrow(appo2))
  #prova2<-prop.test(x = c(sum(appo2$probfav), nrow(appo2[which(appo2$FTR==appo2$fav),])), n = c(nrow(appo2), nrow(appo2)))
  budget<-100
  appo2$importo<-ifelse(appo2$fav=="H", round(budget*appo2$percentualeH), round(appo2$percentualeA*budget))
  appo2$guadperdita<-ifelse(appo2$fav==appo2$FTR & appo2$fav=="H", appo2$B365CH*appo2$importo-appo2$importo,ifelse(appo2$fav==appo2$FTR & appo2$fav=="A", appo2$B365CA*appo2$importo-appo2$importo,-appo2$importo))
  
  vet2<-rbind(vet2,cbind(i,numero2,media2,differenza2,sum(appo2$guadperdita)))
}

vet2<-as.data.frame(vet2)
plot(vet2$i,vet2$V5, type='l')
abline(h=0,col='Red')

d1<-as.data.frame(as.matrix(cbind(c(1,2,3),c(2,3,26),c(4,5,7),c(6,8,33))))
d1
mod1<-lm(d1$V1~d1$V2+d1$V3+d1$V4)
cor(d1)
summary(mod1)
?lm     


library('gtools')
tot<-0
for (i in 1:length(vet)){
  combo<-combinations(n=length(vet),r=i,v=vet,repeats.allowed=F)
  #print(combo)
  tot<-tot+nrow(combo)
}
tot

